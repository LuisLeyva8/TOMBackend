from typing import Literal

from pydantic import BaseModel


class ToggleVisibleRequest(BaseModel):
    visible: Literal[0, 1]
