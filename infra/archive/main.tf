variable "group" { type = string }
variable "name" { type = string }
variable "region" { type = string }

resource "azurerm_storage_account" "archive" {
  name                             = var.name
  location                         = var.region
  resource_group_name              = var.group
  account_tier                     = "Standard"
  account_replication_type         = "LRS"
  min_tls_version                  = "TLS1_2"
  allow_nested_items_to_be_public  = false
  cross_tenant_replication_enabled = false
}
resource "azurerm_storage_container" "containers" {
  for_each              = toset(["editions", "releases"])
  storage_account_id    = azurerm_storage_account.archive.id
  name                  = each.value
  container_access_type = "private"
}
resource "azurerm_storage_table" "index" {
  name               = "Proofs"
  storage_account_id = azurerm_storage_account.archive.id
}
resource "azurerm_user_assigned_identity" "writer" {
  name                = "writer-${var.name}"
  resource_group_name = var.group
  location            = var.region
}
resource "azurerm_role_assignment" "work" {
  for_each                         = toset(["Storage Blob Data Contributor", "Storage Table Data Contributor"])
  scope                            = azurerm_storage_account.archive.id
  principal_id                     = azurerm_user_assigned_identity.writer.principal_id
  role_definition_name             = each.value
  skip_service_principal_aad_check = true
}
output "scope" { value = azurerm_storage_account.archive.id }
output "account" { value = azurerm_storage_account.archive.name }
output "client" { value = azurerm_user_assigned_identity.writer.client_id }
output "identity" { value = azurerm_user_assigned_identity.writer.id }
output "releases" {
  value = "${azurerm_storage_account.archive.primary_blob_endpoint}releases"
}
