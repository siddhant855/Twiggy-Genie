"""Day 1 read-only application. No raw files or ordering operations are exposed."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import get_args

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.catalogue import City, load_catalogue
from app.insights import Summary, cities_csv, summaries

STATIC = Path(__file__).resolve().parent / "static"


def create_app(catalogue_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.views = summaries(load_catalogue(catalogue_path))
        yield

    api = FastAPI(title="Twiggy catalogue", version="0.1.0", lifespan=lifespan)
    api.mount("/static", StaticFiles(directory=STATIC), name="static")

    @api.get("/", include_in_schema=False)
    @api.get("/catalogue", include_in_schema=False)
    def dashboard():
        return FileResponse(STATIC / "index.html")

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "dataset": "twiggy_genie_v1"}

    @api.get("/api/catalogue/summary")
    def summary(open_only: bool = False) -> Summary:
        return api.state.views[None, open_only]

    @api.get("/api/catalogue/cities")
    def cities() -> list[str]:
        return list(get_args(City))

    @api.get("/api/catalogue/cities.csv", response_class=Response)
    def export_cities() -> Response:
        return Response(
            cities_csv(api.state.views),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="cities.csv"'},
        )

    @api.get("/api/catalogue/cities/{city}")
    def city_report(city: str, open_only: bool = False) -> Summary:
        for name in get_args(City):
            if name.casefold() == city.casefold():
                return api.state.views[name, open_only]
        raise HTTPException(status_code=404, detail="Unknown Twiggy city")

    return api


app = create_app()
