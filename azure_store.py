"""Conditional Table writes for proofs. One versioned Blob holds the warehouse."""
from azure.core import MatchConditions
from azure.core.exceptions import (ResourceNotFoundError, ResourceExistsError,
                                   ResourceModifiedError, HttpResponseError)
from azure.data.tables import TableClient, UpdateMode
from azure.storage.blob import BlobClient
from azure.identity import ManagedIdentityCredential


class Newsroom:
    def __init__(self, account, client):
        auth = ManagedIdentityCredential(client_id=client)
        self.table = TableClient(f"https://{account}.table.core.windows.net",
                                 "Proofs", credential=auth)
        self.blob = BlobClient(f"https://{account}.blob.core.windows.net",
                               "editions", "print.duckdb", credential=auth)

    def fetch(self, key):
        try:
            if key == "warehouse":
                stream = self.blob.download_blob()
                return stream.properties.etag, stream.readall()
            entity = self.table.get_entity(key[:3], key)
            return entity.metadata["etag"], entity
        except ResourceNotFoundError:
            return None, None

    def put(self, key, version, value):
        conditional = (dict(etag=version, match_condition=MatchConditions.IfNotModified)
                       if version else {})
        try:
            if key == "warehouse":
                self.blob.upload_blob(value, overwrite=bool(version), **conditional)
            else:
                item = dict(PartitionKey=key[:3], RowKey=key, **value)
                if version:
                    self.table.update_entity(item, mode=UpdateMode.REPLACE, **conditional)
                else:
                    self.table.create_entity(item)
            return True
        except (ResourceModifiedError, ResourceExistsError):
            return False
        except HttpResponseError as error:
            if error.status_code == 412:
                return False
            raise

    def ready(self):
        data = self.table.query_entities("Status eq 'ready'", select=["RowKey"])
        return [item["RowKey"] for item in data]
