"""Corporate HTTPX transport configuration for sync and async CartIQ clients."""
from __future__ import annotations
import asyncio
import os
import ssl
import httpx
from cartiq import AsyncCartIQ, CartIQ

def ssl_context() -> ssl.SSLContext | bool:
    ca_file = os.getenv("CORPORATE_CA_FILE")
    if not ca_file:
        return True
    context = ssl.create_default_context(cafile=ca_file)
    cert_file = os.getenv("CORPORATE_CLIENT_CERT")
    key_file = os.getenv("CORPORATE_CLIENT_KEY")
    if cert_file:
        context.load_cert_chain(certfile=cert_file, keyfile=key_file)
    return context

def sync_example() -> None:
    client = httpx.Client(verify=ssl_context())
    cartiq = CartIQ(http_client=client)
    try:
        print(cartoq.describe())
    finally:
        cartiq.close()  # caller-owned client is not closed here
        client.close()

async def async_example() -> None:
    client = httpx.AsyncClient(verify=ssl_context())
    cartiq = AsyncCartIQ(http_client=client)
    try:
        print(await cartiq.describe())
    finally:
        await cartiq.aclose()  # caller-owned client is not closed here
        await client.aclose()

if __name__ == "__main__":
    sync_example()
    asyncio.run(async_example())
