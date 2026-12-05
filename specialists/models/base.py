"""Base class for the A2A data types (Pydantic models, like DTOs in Spring).

Field names are snake_case in Python and camelCase on the wire (message_id <-> "messageId"),
as the A2A spec uses camelCase JSON.
"""
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class A2AModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_json(self) -> dict:
        """The JSON sent on the wire: camelCase names, empty optional fields left out."""
        return self.model_dump(by_alias=True, exclude_none=True, mode="json")
