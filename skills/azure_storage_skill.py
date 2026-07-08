from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

CONTAINER_NAME = "test-documents"


def _get_container_client(env):
    account_url = f"https://{env['AZURE_STORAGE_ACCOUNT_NAME']}.blob.core.windows.net"
    service_client = BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
    return service_client.get_container_client(CONTAINER_NAME)


def list_container_blobs(env):
    try:
        container_client = _get_container_client(env)
        blob_names = [blob.name for blob in container_client.list_blobs()]
        print(f"Container '{CONTAINER_NAME}' has {len(blob_names)} blob(s).")
        return blob_names

    except ClientAuthenticationError as e:
        raise RuntimeError(f"Authentication failed while listing container blobs: {e.message}") from e
    except ResourceNotFoundError as e:
        raise RuntimeError(f"Container '{CONTAINER_NAME}' not found: {e.message}") from e
    except HttpResponseError as e:
        raise RuntimeError(f"Azure request failed ({e.status_code}) while listing container blobs: {e.message}") from e
    except Exception as e:
        raise RuntimeError(f"Unexpected error while listing container blobs: {e}") from e
