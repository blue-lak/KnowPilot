import asyncio
import sys

# Windows 默认的 ProactorEventLoop 不支持 psycopg 的异步连接，
# 测试时统一切换为 SelectorEventLoop（uvicorn 在 Windows 下也是这么做的）。
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
