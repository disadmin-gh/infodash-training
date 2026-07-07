from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
from azure.search.documents.indexes import SearchIndexClient, SearchIndexerClient
from azure.search.documents.indexes.models import (
    AzureOpenAIEmbeddingSkill,
    AzureOpenAIModelName,
    HnswAlgorithmConfiguration,
    IndexingParameters,
    IndexingParametersConfiguration,
    IndexProjectionMode,
    InputFieldMappingEntry,
    OutputFieldMappingEntry,
    SearchField,
    SearchFieldDataType,
    SearchableField,
    SearchIndex,
    SearchIndexer,
    SearchIndexerDataContainer,
    SearchIndexerDataSourceConnection,
    SearchIndexerIndexProjection,
    SearchIndexerIndexProjectionSelector,
    SearchIndexerIndexProjectionsParameters,
    SearchIndexerSkillset,
    SplitSkill,
    VectorSearch,
    VectorSearchProfile,
)

DATA_SOURCE_NAME = "infodash-blob-datasource"
CONTAINER_NAME = "test-documents"
INDEX_NAME = "infodash-index"
SKILLSET_NAME = "infodash-skillset"
INDEXER_NAME = "infodash-indexer"
VECTOR_PROFILE_NAME = "infodash-vector-profile"
VECTOR_ALGORITHM_NAME = "infodash-vector-hnsw"
VECTOR_DIMENSIONS = 1536
EMBEDDING_MODEL_NAME = AzureOpenAIModelName.TEXT_EMBEDDING3_SMALL


def _get_credential(env):
    return AzureKeyCredential(env["AZURE_SEARCH_ADMIN_KEY"])


def _get_search_endpoint(env):
    return f"https://{env['AZURE_SEARCH_SERVICE_NAME']}.search.windows.net"


def create_data_source(env):
    try:
        client = SearchIndexerClient(_get_search_endpoint(env), _get_credential(env))

        connection_string = (
            f"ResourceId=/subscriptions/{env['AZURE_SUBSCRIPTION_ID']}"
            f"/resourceGroups/{env['AZURE_RESOURCE_GROUP']}"
            f"/providers/Microsoft.Storage/storageAccounts/{env['AZURE_STORAGE_ACCOUNT_NAME']};"
        )

        data_source = SearchIndexerDataSourceConnection(
            name=DATA_SOURCE_NAME,
            type="azureblob",
            connection_string=connection_string,
            container=SearchIndexerDataContainer(name=CONTAINER_NAME),
        )

        result = client.create_or_update_data_source_connection(data_source)
        print(f"Data source '{result.name}' created/updated.")
        return result

    except ClientAuthenticationError as e:
        raise RuntimeError(f"Authentication failed while creating data source: {e.message}") from e
    except HttpResponseError as e:
        raise RuntimeError(f"Azure request failed ({e.status_code}) while creating data source: {e.message}") from e
    except Exception as e:
        raise RuntimeError(f"Unexpected error while creating data source: {e}") from e


def create_index_schema(env):
    try:
        client = SearchIndexClient(_get_search_endpoint(env), _get_credential(env))

        fields = [
            SearchField(
                name="chunk_id",
                type=SearchFieldDataType.String,
                key=True,
                searchable=True,
                filterable=True,
                sortable=True,
                analyzer_name="keyword",
            ),
            SearchableField(name="parent_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="chunk", type=SearchFieldDataType.String),
            SearchField(
                name="test_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=VECTOR_DIMENSIONS,
                vector_search_profile_name=VECTOR_PROFILE_NAME,
            ),
        ]

        vector_search = VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name=VECTOR_ALGORITHM_NAME)],
            profiles=[
                VectorSearchProfile(
                    name=VECTOR_PROFILE_NAME,
                    algorithm_configuration_name=VECTOR_ALGORITHM_NAME,
                )
            ],
        )

        index = SearchIndex(name=INDEX_NAME, fields=fields, vector_search=vector_search)

        result = client.create_or_update_index(index)
        print(f"Index '{result.name}' created/updated.")
        return result

    except ClientAuthenticationError as e:
        raise RuntimeError(f"Authentication failed while creating index: {e.message}") from e
    except HttpResponseError as e:
        raise RuntimeError(f"Azure request failed ({e.status_code}) while creating index: {e.message}") from e
    except Exception as e:
        raise RuntimeError(f"Unexpected error while creating index: {e}") from e


def create_indexer(env):
    try:
        client = SearchIndexerClient(_get_search_endpoint(env), _get_credential(env))

        split_skill = SplitSkill(
            text_split_mode="pages",
            maximum_page_length=2000,
            page_overlap_length=500,
            context="/document",
            inputs=[InputFieldMappingEntry(name="text", source="/document/content")],
            outputs=[OutputFieldMappingEntry(name="textItems", target_name="pages")],
        )

        embedding_skill = AzureOpenAIEmbeddingSkill(
            context="/document/pages/*",
            resource_url=env["AZURE_OPENAI_ENDPOINT"],
            deployment_name=env["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"],
            api_key=env["AZURE_OPENAI_API_KEY"],
            model_name=EMBEDDING_MODEL_NAME,
            dimensions=VECTOR_DIMENSIONS,
            inputs=[InputFieldMappingEntry(name="text", source="/document/pages/*")],
            outputs=[OutputFieldMappingEntry(name="embedding", target_name="test_vector")],
        )

        index_projection = SearchIndexerIndexProjection(
            selectors=[
                SearchIndexerIndexProjectionSelector(
                    target_index_name=INDEX_NAME,
                    parent_key_field_name="parent_id",
                    source_context="/document/pages/*",
                    mappings=[
                        InputFieldMappingEntry(name="chunk", source="/document/pages/*"),
                        InputFieldMappingEntry(name="test_vector", source="/document/pages/*/embedding"),
                    ],
                )
            ],
            parameters=SearchIndexerIndexProjectionsParameters(
                projection_mode=IndexProjectionMode.SKIP_INDEXING_PARENT_DOCUMENTS,
            ),
        )

        skillset = SearchIndexerSkillset(
            name=SKILLSET_NAME,
            skills=[split_skill, embedding_skill],
            index_projection=index_projection,
        )
        client.create_or_update_skillset(skillset)
        print(f"Skillset '{SKILLSET_NAME}' created/updated.")

        indexer = SearchIndexer(
            name=INDEXER_NAME,
            data_source_name=DATA_SOURCE_NAME,
            target_index_name=INDEX_NAME,
            skillset_name=SKILLSET_NAME,
            parameters=IndexingParameters(
                configuration=IndexingParametersConfiguration(
                    data_to_extract="contentAndMetadata", query_timeout=None
                ),
            ),
        )

        result = client.create_or_update_indexer(indexer)
        print(f"Indexer '{result.name}' created/updated.")
        return result

    except ClientAuthenticationError as e:
        raise RuntimeError(f"Authentication failed while creating indexer: {e.message}") from e
    except HttpResponseError as e:
        raise RuntimeError(f"Azure request failed ({e.status_code}) while creating indexer: {e.message}") from e
    except Exception as e:
        raise RuntimeError(f"Unexpected error while creating indexer: {e}") from e
