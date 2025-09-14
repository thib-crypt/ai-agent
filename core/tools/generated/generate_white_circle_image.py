
from __future__ import annotations
from typing import Optional, Any

from core.base_tool import tool, ToolError

from pydantic import BaseModel, Field

class GenerateWhiteCircleImageParams(BaseModel):
    path: str = Field(description="The file path to save the image")

@tool(
    name='generate_white_circle_image',
    description='Generate an image file with a white circle on a black background.',
    parameters_schema=GenerateWhiteCircleImageParams,
    tags=['image', 'circle', 'white', 'black', 'create']
)
def generate_white_circle_image(**kwargs) -> Any:
    from PIL import Image, ImageDraw
    
    def generate_white_circle_image(path: str):
        size = (200, 200)
        image = Image.new('RGB', size, 'black')
        draw = ImageDraw.Draw(image)
        center = (size[0] // 2, size[1] // 2)
        radius = 80
        left_up_point = (center[0] - radius, center[1] - radius)
        right_down_point = (center[0] + radius, center[1] + radius)
        draw.ellipse([left_up_point, right_down_point], fill='white')
        image.save(path)
        return path
    
    # The main call to this function should be handled externally, not inside this code.
