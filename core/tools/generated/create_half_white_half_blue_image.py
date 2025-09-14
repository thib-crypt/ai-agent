
from __future__ import annotations
from typing import Optional, Any

from core.base_tool import tool, ToolError

from pydantic import BaseModel, Field

class CreateHalfWhiteHalfBlueImageParams(BaseModel):
    pass

@tool(
    name='create_half_white_half_blue_image',
    description='Create a 100x100 image split vertically half white and half blue',
    parameters_schema=CreateHalfWhiteHalfBlueImageParams,
    tags=['image', 'creation', 'white', 'blue']
)
def create_half_white_half_blue_image(**kwargs) -> Any:
    from PIL import Image
    
    def create_half_white_half_blue_image():
        width, height = 100, 100
        image = Image.new('RGB', (width, height))
        for x in range(width):
            for y in range(height):
                if x < width // 2:
                    image.putpixel((x, y), (255, 255, 255))  # White
                else:
                    image.putpixel((x, y), (0, 0, 255))  # Blue
        path = 'half_white_half_blue.png'
        image.save(path)
        return path
