import os
import sys

from dotenv import load_dotenv

from skills.azure_search_skill import create_data_source, create_index_schema, create_indexer

VARS = [
    "AZURE_SUBSCRIPTION_ID",
    "AZURE_RESOURCE_GROUP",
    "AZURE_SEARCH_SERVICE_NAME",
    "AZURE_LOCATION",
    "AZURE_STORAGE_ACCOUNT_NAME",
    "AZURE_STORAGE_ACCOUNT_KEY",
    "AZURE_SEARCH_ADMIN_KEY",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT",
]


def load_env():
    load_dotenv()

    env = {}
    for name in VARS:
        value = os.getenv(name)
        env[name] = value
        print(f"{name}: {value if value is not None else 'NOT SET'}")

    missing = [name for name, value in env.items() if not value]
    if missing:
        print(f"\nMissing required environment variable(s): {', '.join(missing)}")
        sys.exit(1)

    return env


def check_search_service(env):
    from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.search import SearchManagementClient

    try:
        print("\nAuthenticating to Azure...")
        credential = DefaultAzureCredential()

        client = SearchManagementClient(credential, env["AZURE_SUBSCRIPTION_ID"])

        print(f"Looking up search service '{env['AZURE_SEARCH_SERVICE_NAME']}'...")
        service = client.services.get(env["AZURE_RESOURCE_GROUP"], env["AZURE_SEARCH_SERVICE_NAME"])

        print(f"\nSearch service '{service.name}' found:")
        print(f"  Status: {service.status}")
        print(f"  Status details: {service.status_details or 'none'}")
        print(f"  Provisioning state: {service.provisioning_state}")
        print(f"  SKU: {service.sku.name}")
        print(f"  Location: {service.location}")

    except ClientAuthenticationError as e:
        print(f"\nAuthentication failed: {e.message}")
        sys.exit(1)
    except HttpResponseError as e:
        if e.status_code == 404:
            print(f"\nSearch service '{env['AZURE_SEARCH_SERVICE_NAME']}' was not found "
                  f"in resource group '{env['AZURE_RESOURCE_GROUP']}'.")
        else:
            print(f"\nAzure request failed ({e.status_code}): {e.message}")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error while checking the search service: {e}")
        sys.exit(1)


def check_storage_account(env):
    from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.storage import StorageManagementClient
    from azure.mgmt.storage.models import (
        Sku,
        StorageAccountCreateParameters,
        StorageAccountPropertiesCreateParameters,
    )

    account_name = env["AZURE_STORAGE_ACCOUNT_NAME"]
    resource_group = env["AZURE_RESOURCE_GROUP"]

    try:
        print("\nAuthenticating to Azure...")
        credential = DefaultAzureCredential()
        client = StorageManagementClient(credential, env["AZURE_SUBSCRIPTION_ID"])

        print(f"Looking up storage account '{account_name}'...")
        try:
            account = client.storage_accounts.get_properties(resource_group, account_name)
            print(f"Storage account '{account_name}' found.")
        except HttpResponseError as e:
            if e.status_code != 404:
                raise
            print(f"Storage account '{account_name}' not found. Creating it...")
            poller = client.storage_accounts.begin_create(
                resource_group,
                account_name,
                StorageAccountCreateParameters(
                    location=env["AZURE_LOCATION"],
                    kind="StorageV2",
                    sku=Sku(name="Standard_LRS"),
                    properties=StorageAccountPropertiesCreateParameters(access_tier="Hot"),
                ),
            )
            account = poller.result()
            print(f"Storage account '{account_name}' created.")

        keys = client.storage_accounts.list_keys(resource_group, account_name)
        primary_key = keys.keys_property[0].value
        masked_key = f"{'*' * 8}{primary_key[-4:]}"
        connection_string = (
            f"DefaultEndpointsProtocol=https;AccountName={account_name};"
            f"AccountKey={masked_key};EndpointSuffix=core.windows.net"
        )

        print(f"\nStorage account '{account.name}':")
        print(f"  Status: {account.properties.status_of_primary}")
        print(f"  Access tier: {account.properties.access_tier}")
        print(f"  Connection string: {connection_string}")

    except ClientAuthenticationError as e:
        print(f"\nAuthentication failed: {e.message}")
        sys.exit(1)
    except HttpResponseError as e:
        print(f"\nAzure request failed ({e.status_code}): {e.message}")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error while checking the storage account: {e}")
        sys.exit(1)


TEST_DOCUMENTS = {
    "sample_contract.txt": (
        "SAMPLE SERVICES AGREEMENT\n\n"
        "This Services Agreement (\"Agreement\") is entered into as of the Effective Date "
        "by and between Acme Corp (\"Client\") and Example Consulting LLC (\"Consultant\"). "
        "Consultant agrees to provide the services described in Exhibit A in exchange for "
        "the fees set forth in Exhibit B. This Agreement shall remain in effect until "
        "terminated by either party upon thirty (30) days written notice.\n"
    ),
    "sample_nda.txt": (
        "MUTUAL NON-DISCLOSURE AGREEMENT\n\n"
        "This Mutual Non-Disclosure Agreement is made between the parties identified below "
        "for the purpose of preventing unauthorized disclosure of Confidential Information. "
        "The parties agree not to disclose Confidential Information to any third party "
        "without prior written consent, and shall use the same degree of care to protect "
        "such information as they use for their own confidential materials.\n"
    ),
    "sample_privacy_policy.txt": (
        "PRIVACY POLICY (SAMPLE)\n\n"
        "This Privacy Policy describes how personal information is collected, used, and "
        "disclosed when you use our services. We collect information you provide directly "
        "to us, information collected automatically, and information from third parties. "
        "By using our services, you consent to the collection and use of information in "
        "accordance with this policy.\n"
    ),
}


def upload_test_documents(env):
    from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceExistsError
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.storage import StorageManagementClient
    from azure.storage.blob import BlobClient, ContainerClient

    account_name = env["AZURE_STORAGE_ACCOUNT_NAME"]
    resource_group = env["AZURE_RESOURCE_GROUP"]
    container_name = "test-documents"
    account_url = f"https://{account_name}.blob.core.windows.net"

    try:
        credential = DefaultAzureCredential()
        mgmt_client = StorageManagementClient(credential, env["AZURE_SUBSCRIPTION_ID"])
        keys = mgmt_client.storage_accounts.list_keys(resource_group, account_name)
        account_key = keys.keys_property[0].value

        container_client = ContainerClient(
            account_url=account_url, container_name=container_name, credential=account_key
        )
        try:
            container_client.create_container()
            print(f"\nCreated container '{container_name}'.")
        except ResourceExistsError:
            print(f"\nContainer '{container_name}' already exists.")

        print("Uploading test documents...")
        for blob_name, content in TEST_DOCUMENTS.items():
            blob_client = BlobClient(
                account_url=account_url,
                container_name=container_name,
                blob_name=blob_name,
                credential=account_key,
            )
            blob_client.upload_blob(content.encode("utf-8"), overwrite=True)
            print(f"  Uploaded: {blob_client.url}")

    except ClientAuthenticationError as e:
        print(f"\nAuthentication failed: {e.message}")
        sys.exit(1)
    except HttpResponseError as e:
        print(f"\nAzure request failed ({e.status_code}): {e.message}")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error while uploading test documents: {e}")
        sys.exit(1)


def main():
    env = load_env()
    check_search_service(env)
    check_storage_account(env)
    upload_test_documents(env)

    print("\nCreating data source...")
    create_data_source(env)

    print("\nCreating index schema...")
    create_index_schema(env)

    print("\nCreating indexer...")
    create_indexer(env)


if __name__ == "__main__":
    main()
