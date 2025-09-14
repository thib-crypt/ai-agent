
from __future__ import annotations
from typing import Optional, Any

from core.base_tool import tool, ToolError

from pydantic import BaseModel, Field

class CreateWhiteCircleImageParams(BaseModel):
    path: str = Field(description="The file path to save the image")

@tool(
    name='create_white_circle_image',
    description='Create an image file with a white circle on a black background.',
    parameters_schema=CreateWhiteCircleImageParams,
    tags=['image', 'circle', 'white', 'black', 'create']
)
def create_white_circle_image(**kwargs) -> Any:
    from PIL import Image, ImageDraw
    
    def create_white_circle_image(path: str):
        # Create a black background image
        size = (200, 200)
        image = Image.new('RGB', size, 'black')
        draw = ImageDraw.Draw(image)
        # Draw a white circle in the center
        center = (size[0] // 2, size[1] // 2)
        radius = 80
        left_up_point = (center[0] - radius, center[1] - radius)
        right_down_point = (center[0] + radius, center[1] + radius)
        draw.ellipse([left_up_point, right_down_point], fill='white')
        # Save the image
        image.save(path)
        return path
    
    # The main call to the function must be made outside this definition, in the tool handler.
