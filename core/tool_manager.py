"""
Tool Manager for handling tool execution and orchestration
"""
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Union, Callable
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field

from .base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry
from .config import config

logger = logging.getLogger(__name__)


@dataclass
class ToolExecution:
    """Represents a tool execution request"""
    tool_name: str
    parameters: Dict[str, Any]
    execution_id: str
    timestamp: float = field(default_factory=time.time)
    timeout: Optional[float] = None
    callback: Optional[Callable] = None


@dataclass
class ExecutionHistory:
    """History of tool executions"""
    execution_id: str
    tool_name: str
    parameters: Dict[str, Any]
    result: ToolResult
    timestamp: float
    duration: float


class ToolManager:
    """Manages tool execution, orchestration, and monitoring"""
    
    def __init__(
        self,
        max_workers: int = 4,
        default_timeout: float = 30.0,
        max_history: int = 1000
    ):
        self.max_workers = max_workers
        self.default_timeout = default_timeout
        self.max_history = max_history
        
        # Thread pool for tool execution
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        
        # Execution tracking
        self.active_executions: Dict[str, ToolExecution] = {}
        self.execution_history: List[ExecutionHistory] = []
        self.execution_counter = 0
        
        # Tool instances cache
        self.tool_cache: Dict[str, BaseTool] = {}
        
        # Metrics
        self.total_executions = 0
        self.successful_executions = 0
        self.failed_executions = 0
        self.total_execution_time = 0.0
    
    def get_tool(self, tool_name: str, config_override: Optional[Dict[str, Any]] = None) -> BaseTool:
        """Get a tool instance with optional config override"""
        cache_key = tool_name
        if config_override:
            cache_key += "_" + str(hash(json.dumps(config_override, sort_keys=True)))
        
        if cache_key not in self.tool_cache:
            self.tool_cache[cache_key] = tool_registry.get_tool(tool_name, config_override)
        
        return self.tool_cache[cache_key]
    
    def execute_tool(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        timeout: Optional[float] = None,
        config_override: Optional[Dict[str, Any]] = None
    ) -> ToolResult:
        """Execute a tool synchronously"""
        execution_id = self._generate_execution_id()
        start_time = time.time()
        
        try:
            # Get tool instance
            tool = self.get_tool(tool_name, config_override)
            
            # Create execution record
            execution = ToolExecution(
                tool_name=tool_name,
                parameters=parameters,
                execution_id=execution_id,
                timeout=timeout or self.default_timeout
            )
            
            self.active_executions[execution_id] = execution
            
            # Execute tool with timeout
            try:
                future = self.executor.submit(tool.safe_execute, **parameters)
                result = future.result(timeout=execution.timeout)
            except FutureTimeoutError:
                result = ToolResult(
                    status=ToolStatus.TIMEOUT,
                    error=f"Tool execution timed out after {execution.timeout}s"
                )
            
            # Update metrics
            duration = time.time() - start_time
            self.total_executions += 1
            self.total_execution_time += duration
            
            if result.status == ToolStatus.SUCCESS:
                self.successful_executions += 1
            else:
                self.failed_executions += 1
            
            # Store in history
            history_entry = ExecutionHistory(
                execution_id=execution_id,
                tool_name=tool_name,
                parameters=parameters,
                result=result,
                timestamp=start_time,
                duration=duration
            )
            self.execution_history.append(history_entry)
            
            # Limit history size
            if len(self.execution_history) > self.max_history:
                self.execution_history = self.execution_history[-self.max_history:]
            
            logger.info(f"Tool {tool_name} executed with status {result.status.value}")
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            self.total_executions += 1
            self.failed_executions += 1
            self.total_execution_time += duration
            
            error_result = ToolResult(
                status=ToolStatus.ERROR,
                error=str(e),
                execution_time=duration
            )
            
            logger.error(f"Tool {tool_name} execution failed: {e}")
            return error_result
            
        finally:
            # Clean up active execution
            if execution_id in self.active_executions:
                del self.active_executions[execution_id]
    
    async def aexecute_tool(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        timeout: Optional[float] = None,
        config_override: Optional[Dict[str, Any]] = None
    ) -> ToolResult:
        """Execute a tool asynchronously"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.execute_tool,
            tool_name,
            parameters,
            timeout,
            config_override
        )
    
    def execute_tools_parallel(
        self,
        tool_executions: List[Dict[str, Any]],
        max_parallel: Optional[int] = None
    ) -> List[ToolResult]:
        """Execute multiple tools in parallel"""
        max_parallel = max_parallel or self.max_workers
        
        futures = []
        results = []
        
        for i, execution in enumerate(tool_executions):
            future = self.executor.submit(
                self.execute_tool,
                execution["tool_name"],
                execution["parameters"],
                execution.get("timeout"),
                execution.get("config_override")
            )
            futures.append(future)
            
            # Limit parallel executions
            if len(futures) >= max_parallel:
                # Wait for oldest future to complete
                result = futures.pop(0).result()
                results.append(result)
        
        # Wait for remaining futures
        for future in futures:
            results.append(future.result())
        
        return results
    
    async def aexecute_tools_parallel(
        self,
        tool_executions: List[Dict[str, Any]],
        max_parallel: Optional[int] = None
    ) -> List[ToolResult]:
        """Execute multiple tools in parallel asynchronously"""
        max_parallel = max_parallel or self.max_workers
        
        semaphore = asyncio.Semaphore(max_parallel)
        
        async def execute_with_semaphore(execution):
            async with semaphore:
                return await self.aexecute_tool(
                    execution["tool_name"],
                    execution["parameters"],
                    execution.get("timeout"),
                    execution.get("config_override")
                )
        
        tasks = [execute_with_semaphore(execution) for execution in tool_executions]
        return await asyncio.gather(*tasks)
    
    def execute_tool_chain(
        self,
        chain: List[Dict[str, Any]],
        stop_on_error: bool = True,
        pass_results: bool = True
    ) -> List[ToolResult]:
        """Execute tools in sequence, optionally passing results between tools"""
        results = []
        context = {}
        
        for step in chain:
            tool_name = step["tool_name"]
            parameters = step["parameters"].copy()
            
            # Inject previous results if requested
            if pass_results and results:
                parameters["_previous_results"] = [r.data for r in results if r.status == ToolStatus.SUCCESS]
                parameters["_context"] = context
            
            result = self.execute_tool(
                tool_name,
                parameters,
                step.get("timeout"),
                step.get("config_override")
            )
            
            results.append(result)
            
            # Update context with successful results
            if result.status == ToolStatus.SUCCESS:
                context[f"{tool_name}_result"] = result.data
            
            # Stop on error if requested
            if stop_on_error and result.status != ToolStatus.SUCCESS:
                logger.warning(f"Tool chain stopped due to error in {tool_name}")
                break
        
        return results
    
    def get_available_tools(self) -> List[str]:
        """Get list of available tools"""
        return tool_registry.list_tools()
    
    def get_tool_info(self, tool_name: str) -> Dict[str, Any]:
        """Get information about a specific tool"""
        return tool_registry.get_tool_info(tool_name)
    
    def get_all_tools_info(self) -> List[Dict[str, Any]]:
        """Get information about all available tools"""
        return tool_registry.get_all_tools_info()
    
    def get_openai_functions(self, tool_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Get OpenAI function definitions for tools"""
        return tool_registry.get_openai_functions(tool_names)
    
    def cancel_execution(self, execution_id: str) -> bool:
        """Cancel an active execution"""
        if execution_id in self.active_executions:
            # Note: This is a simplified cancellation
            # In practice, you might need more sophisticated cancellation logic
            del self.active_executions[execution_id]
            return True
        return False
    
    def get_active_executions(self) -> List[ToolExecution]:
        """Get list of active executions"""
        return list(self.active_executions.values())
    
    def get_execution_history(
        self,
        tool_name: Optional[str] = None,
        limit: Optional[int] = None,
        status_filter: Optional[ToolStatus] = None
    ) -> List[ExecutionHistory]:
        """Get execution history with optional filters"""
        history = self.execution_history.copy()
        
        # Apply filters
        if tool_name:
            history = [h for h in history if h.tool_name == tool_name]
        
        if status_filter:
            history = [h for h in history if h.result.status == status_filter]
        
        # Sort by timestamp (newest first)
        history.sort(key=lambda h: h.timestamp, reverse=True)
        
        # Apply limit
        if limit:
            history = history[:limit]
        
        return history
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get execution metrics"""
        success_rate = (
            self.successful_executions / max(1, self.total_executions) * 100
        )
        
        avg_execution_time = (
            self.total_execution_time / max(1, self.total_executions)
        )
        
        # Tool-specific metrics
        tool_metrics = {}
        for history in self.execution_history:
            tool_name = history.tool_name
            if tool_name not in tool_metrics:
                tool_metrics[tool_name] = {
                    "executions": 0,
                    "successes": 0,
                    "failures": 0,
                    "total_time": 0.0
                }
            
            tool_metrics[tool_name]["executions"] += 1
            tool_metrics[tool_name]["total_time"] += history.duration
            
            if history.result.status == ToolStatus.SUCCESS:
                tool_metrics[tool_name]["successes"] += 1
            else:
                tool_metrics[tool_name]["failures"] += 1
        
        # Calculate averages for each tool
        for tool_name, metrics in tool_metrics.items():
            metrics["success_rate"] = (
                metrics["successes"] / max(1, metrics["executions"]) * 100
            )
            metrics["avg_execution_time"] = (
                metrics["total_time"] / max(1, metrics["executions"])
            )
        
        return {
            "total_executions": self.total_executions,
            "successful_executions": self.successful_executions,
            "failed_executions": self.failed_executions,
            "success_rate": success_rate,
            "total_execution_time": self.total_execution_time,
            "average_execution_time": avg_execution_time,
            "active_executions": len(self.active_executions),
            "tool_metrics": tool_metrics
        }
    
    def clear_history(self):
        """Clear execution history"""
        self.execution_history.clear()
    
    def reset_metrics(self):
        """Reset all metrics"""
        self.total_executions = 0
        self.successful_executions = 0
        self.failed_executions = 0
        self.total_execution_time = 0.0
        self.execution_history.clear()
    
    def clear_cache(self):
        """Clear tool cache"""
        self.tool_cache.clear()
    
    def shutdown(self):
        """Shutdown the tool manager"""
        self.executor.shutdown(wait=True)
        logger.info("Tool manager shut down")
    
    def _generate_execution_id(self) -> str:
        """Generate a unique execution ID"""
        self.execution_counter += 1
        return f"exec_{int(time.time())}_{self.execution_counter}"


# Global tool manager instance
tool_manager = ToolManager()