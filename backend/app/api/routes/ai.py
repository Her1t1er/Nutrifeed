"""Information about the active food recognition model, for apps that run it on the device."""

from __future__ import annotations

from fastapi import APIRouter

from app.ai.model_config import RUNTIME_BROWSER
from app.ai.model_registry import registry
from app.core.dependencies import DB, CurrentUser
from app.schemas.common import ERROR_RESPONSES
from app.schemas.recognition import ActiveModelInfoOut
from app.services import model_service

router = APIRouter(prefix="/ai", tags=["Recognition & confirmation"], responses=ERROR_RESPONSES)


@router.get("/model", response_model=ActiveModelInfoOut)
def active_model(_: CurrentUser, db: DB):
    """The active model. When ``runtime`` is ``browser`` the app loads ``model_url``, runs the photo through
    it and sends the scores with the upload (``client_predictions`` on ``POST /meals/analyze``)."""
    st = registry.status(db)
    m = model_service.active(db)
    if m is None or not st.available:
        return ActiveModelInfoOut(available=st.available, runtime="server" if st.available else None,
                                  model_version=st.model_version, is_mock=st.is_mock, task_type=None,
                                  class_labels=[], input_size=None, preprocessing=None,
                                  multi_label_threshold=None, model_url=None)
    in_browser = m.runtime == RUNTIME_BROWSER
    return ActiveModelInfoOut(
        available=True, runtime=m.runtime, model_version=m.version, is_mock=False, task_type=m.task_type.value,
        class_labels=list(m.class_labels), input_size=m.input_size, preprocessing=m.preprocessing,
        multi_label_threshold=m.multi_label_threshold,
        model_url=f"/models/{m.version}/model.json" if in_browser else None)
