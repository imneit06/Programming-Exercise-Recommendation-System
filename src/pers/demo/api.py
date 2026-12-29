"""Local demo API: a thin FastAPI adapter over the prepared bundle and the shared runtime.

The bundle is loaded once when the app is built. A request never trains, fetches or reads labels; if the bundle
cannot be loaded every /api route answers 503 instead of guessing.
"""
import logging
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from pers.core.contracts import MAX_RECOMMENDATIONS
from pers.demo.bundle import BundleError, load_bundle
from pers.demo.runtime import DemoResult, DemoRuntime, UnknownModel, UnknownSample, utc_text

logger = logging.getLogger(__name__)
INVALID_PREFIX = 'Yêu cầu không hợp lệ'
MALFORMED_BODY = f'{INVALID_PREFIX}: nội dung JSON không đúng định dạng.'
Tag = Annotated[str, Field(min_length=1, max_length=64)]


class RecommendationBody(BaseModel):
    model_config = ConfigDict(extra='forbid')

    context: Literal['temporal', 'random_ac']
    model: Literal['hybrid', 'bpr', 'time_bpr', 'als', 'time_als', 'content', 'popularity']
    handle: str | None = Field(default=None, pattern=r'^[A-Za-z0-9_.-]{3,24}$')
    sample_id: str | None = Field(default=None, max_length=64)
    k: StrictInt = Field(ge=1, le=MAX_RECOMMENDATIONS)
    tags: list[Tag] = Field(default_factory=list, max_length=50)
    rating_min: StrictInt | None = Field(default=None, ge=0)
    rating_max: StrictInt | None = Field(default=None, ge=0)

    @model_validator(mode='after')
    def _consistent(self):
        if self.handle is not None and self.sample_id is not None:
            raise ValueError('chỉ gửi handle hoặc sample_id, không gửi cả hai')
        if None not in (self.rating_min, self.rating_max) and self.rating_min > self.rating_max:
            raise ValueError('rating_min không được lớn hơn rating_max')
        return self

    def filters(self) -> dict:
        found = dict(tags=self.tags or None, rating_min=self.rating_min, rating_max=self.rating_max)
        return {key: value for key, value in found.items() if value is not None}


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({'error': {'code': code, 'message': message}}, status_code=status)


def _payload(result: DemoResult) -> dict:
    band = None if result.challenge_band is None else dict(low=result.challenge_band[0], high=result.challenge_band[1])
    items = [dict(problem_id=i.problem_id, name=i.name, tags=list(i.tags), rating=i.rating, url=i.url,
                  score_source=i.score_source, reasons=list(i.reasons), gap=i.gap, band_position=i.band_position,
                  breakdown=i.breakdown)
             for i in result.items]
    return dict(result_mode=result.result_mode, context=result.context, model=result.model,
                data_as_of=utc_text(result.data_as_of), fallback_flags=list(result.fallback_flags),
                candidates_after_filter=result.candidates_after_filter, proficiency_estimate=result.proficiency_estimate,
                challenge_band=band, items=items, profile=result.profile)


def create_app(bundle_dir: Path | None, static_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title='PERS local demo', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.runtime, app.state.bundle_error, info = None, None, None
    try:
        if bundle_dir is None:
            raise BundleError('chưa chỉ định bundle demo')
        runtime = DemoRuntime.from_bundle(load_bundle(Path(bundle_dir)))
        info = runtime.info()  # fixed for the bundle: computed once, so a failure makes the bundle unavailable
        app.state.runtime = runtime
    except (BundleError, OSError, ValueError) as error:
        app.state.bundle_error = str(error)

    def unavailable(reason: str | None = None) -> JSONResponse:
        return _error(503, 'bundle_unavailable',
                      f'Bundle demo chưa sẵn sàng hoặc không tương thích: {reason or app.state.bundle_error}')

    @app.exception_handler(RequestValidationError)
    async def _invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0]
        if first['type'] in ('json_invalid', 'model_attributes_type'):
            return _error(422, 'invalid_request', MALFORMED_BODY)
        if first['type'] == 'value_error':
            detail = str(first['ctx']['error'])
        else:
            detail = '.'.join(str(part) for part in first['loc'] if part not in ('body', 'query')) or 'body'
        return _error(422, 'invalid_request', f'{INVALID_PREFIX}: {detail}')

    @app.get('/api/demo')
    def demo_info():
        return unavailable() if app.state.runtime is None else info

    @app.post('/api/recommendations')
    def recommendations(body: RecommendationBody):
        runtime = app.state.runtime
        if runtime is None:
            return unavailable()
        try:
            if body.handle is None and body.sample_id is None:
                user_id = None
            else:
                try:
                    user_id = runtime.resolve(body.context, handle=body.handle, sample_id=body.sample_id)
                except UnknownSample:
                    return _error(422, 'invalid_request', f'{INVALID_PREFIX}: sample_id')
                if user_id is None:
                    return _payload(runtime.unavailable(body.context, body.model))
            return _payload(runtime.recommend(body.context, body.model, user_id, body.k, body.filters()))
        except UnknownModel:
            return _error(422, 'invalid_request', f'{INVALID_PREFIX}: model')
        except BundleError as error:
            return unavailable(str(error))
        except Exception:  # keep the JSON error contract for anything unexpected
            logger.exception('Unexpected failure while building recommendations')
            return _error(500, 'internal_error', 'Lỗi nội bộ khi tạo gợi ý. Vui lòng thử lại hoặc kiểm tra log backend.')

    if static_dir is not None:
        app.mount('/', StaticFiles(directory=static_dir, html=True), name='static')  # after /api so it never shadows it
    return app
