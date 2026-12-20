import psycopg
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.core.config import get_settings

router = APIRouter(tags=["health"])


async def check_postgres() -> str:
    """连一下 Postgres 并执行 SELECT 1，成功返回 ok，失败返回错误信息。"""
    settings = get_settings()
    try:
        conn = await psycopg.AsyncConnection.connect(
            settings.postgres_dsn, connect_timeout=2
        )
        try:
            await conn.execute("SELECT 1")
        finally:
            await conn.close()
        return "ok"
    except Exception as exc:  # noqa: BLE001 - 健康检查边界，任何异常都记为失败
        return f"error: {type(exc).__name__}"


async def check_redis() -> str:
    """PING 一下 Redis，成功返回 ok，失败返回错误信息。"""
    settings = get_settings()
    client = Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        await client.ping()
        return "ok"
    except Exception as exc:  # noqa: BLE001 - 健康检查边界，任何异常都记为失败
        return f"error: {type(exc).__name__}"
    finally:
        await client.aclose()


@router.get("/health")
async def health() -> JSONResponse:
    checks = {
        "postgres": await check_postgres(),
        "redis": await check_redis(),
    }
    healthy = all(value == "ok" for value in checks.values())
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ok" if healthy else "error", "checks": checks},
    )
