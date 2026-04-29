from lsegkd.api.services.street_events.methods._get_event_headlines import (
    EventHeadlineModel,
)
from lsegkd.xml.transcript import EventTranscript

TranscriptModel = EventTranscript
HeadlineModel = EventHeadlineModel

__all__ = ["HeadlineModel", "TranscriptModel"]
