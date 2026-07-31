from fastapi import FastAPI

app = FastAPI(
    title="NFL Fantasy Football Intelligence Platform API",
    version="0.1.0",
)


@app.get("/")
def read_root() -> dict[str, str]:
    return {
        "message": "NFL Fantasy Football Intelligence Platform API is running"
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}