# Corporate network setup

The SDK uses HTTPX. HTTPX honors proxy and certificate environment variables by default.

## Proxies

Set HTTPS_PROXY and NO_PROXY before starting Python:

~~~bash
export HTTPS_PROXY="http://proxy.corp.example:8080"
export NO_PROXY="localhost,127.0.0.1,.internal.example"
~~~

Or pass an explicit proxy to the caller-owned HTTPX client:

~~~python
import httpx
from cartiq import CartIQ

http_client = httpx.Client(proxy="http://proxy.corp.example:8080")
cartiq = CartIQ(http_client=http_client)
try:
    print(cartiq.describe())
finally:
    cartiq.close()  # does not close a caller-owned client
    http_client.close()
~~~

## Custom certificate authorities

Set SSL_CERT_FILE to a PEM bundle, or create an SSL context:

~~~python
import ssl
import httpx
from cartiq import CartIQ

context = ssl.create_default_context(cafile="/etc/ssl/certs/corporate-ca.pem")
http_client = httpx.Client(verify=context)
cartiq = CartIQ(http_client=http_client)
try:
    print(cartiq.describe())
finally:
    cartiq.close()
    http_client.close()
~~~

To use the operating-system trust store, the optional truststore package can provide an SSL context:

~~~python
import truststore
context = truststore.SSLContext()
http_client = httpx.Client(verify=context)
~~~

Install truststore separately if you choose this approach.

## Client certificates (mTLS)

Load the client certificate and private key into the SSL context:

~~~python
import ssl
import httpx

context = ssl.create_default_context(cafile="/etc/ssl/certs/corporate-ca.pem")
context.load_cert_chain(
    certfile="/etc/ssl/certs/client-cert.pem",
    keyfile="/etc/ssl/private/client-key.pem",
)
http_client = httpx.Client(verify=context)
~~~

Protect private keys with your organization's secret-management policy. Do not commit certificates or keys.

## Async client

The same configuration works with httpx.AsyncClient and AsyncCartIQ:

~~~python
import asyncio
import ssl
import httpx
from cartiq import AsyncCartIQ

async def main():
    context = ssl.create_default_context(cafile="/etc/ssl/certs/corporate-ca.pem")
    http_client = httpx.AsyncClient(verify=context, proxy="http://proxy.corp.example:8080")
    cartiq = AsyncCartIQ(http_client=http_client)
    try:
        print(await cartiq.describe())
    finally:
        await cartiq.aclose()  # caller-owned client remains open
        await http_client.aclose()

asyncio.run(main())
~~~

## Client ownership

When you pass http_client, you own its lifecycle. CartIQ.close() and AsyncCartIQ.aclose() intentionally do not close a caller-supplied client. Close the HTTPX client yourself after all SDK clients sharing it have finished. Clients created internally by the SDK are closed by the SDK's context manager or close method.

See the HTTPX documentation for environment variables and SSL configuration.
