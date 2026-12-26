locals {
  suffix = substr(sha256("${var.subscription}/${var.group}"), 0, 10)
  site   = "cutline-${local.suffix}"
  path   = "${path.module}/.."
  code = sort(concat(
    ["requirements.txt", "function_app.py", "server.py", "azure_store.py", "ledger.py", "copydesk.py", "press.py",
    "common.txt", "press.sql", "queries.sql", "host.json"],
    tolist(fileset(local.path, "{examples,templates,static}/*"))
  ))
  version = sha256(join("", [for f in local.code : filesha256("${local.path}/${f}")]))
}

resource "azurerm_resource_group" "desk" {
  name     = var.group
  location = var.location
}

module "archive" {
  source = "./archive"
  group  = azurerm_resource_group.desk.name
  region = azurerm_resource_group.desk.location
  name   = "cutline${local.suffix}"
}

resource "azurerm_service_plan" "flex" {
  name                = "press-${local.site}"
  location            = azurerm_resource_group.desk.location
  resource_group_name = azurerm_resource_group.desk.name
  os_type             = "Linux"
  sku_name            = "FC1"
}

resource "azurerm_function_app_flex_consumption" "cutline" {
  name                              = local.site
  location                          = azurerm_resource_group.desk.location
  resource_group_name               = azurerm_resource_group.desk.name
  service_plan_id                   = azurerm_service_plan.flex.id
  runtime_name                      = "python"
  runtime_version                   = "3.12"
  https_only                        = true
  storage_container_type            = "blobContainer"
  storage_container_endpoint        = module.archive.releases
  storage_authentication_type       = "UserAssignedIdentity"
  storage_user_assigned_identity_id = module.archive.identity
  maximum_instance_count            = 40
  instance_memory_in_mb             = 2048
  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [module.archive.identity]
  }
  site_config { minimum_tls_version = "1.2" }
  app_settings = {
    PYTHON_THREADPOOL_THREAD_COUNT     = "12"
    CUT_ID                             = module.archive.client
    CUT_STORE                          = module.archive.account
    CUT_VERSION                        = local.version
    CUT_TIMER                          = var.interval
    AzureWebJobsStorage__accountName   = module.archive.account
    AzureWebJobsStorage__credential    = "managedidentity"
    PYTHON_ISOLATE_WORKER_DEPENDENCIES = "1"
  }
  depends_on = [module.archive]
}

resource "azurerm_role_assignment" "timer" {
  scope                            = module.archive.scope
  role_definition_name             = "Storage Blob Data Owner"
  principal_id                     = azurerm_function_app_flex_consumption.cutline.identity[0].principal_id
  skip_service_principal_aad_check = true
}

resource "terraform_data" "release" {
  triggers_replace = [local.version, var.interval, filesha256("release.py"),
  azurerm_function_app_flex_consumption.cutline.id]
  depends_on = [azurerm_role_assignment.timer]
  provisioner "local-exec" {
    command = "python release.py"
    environment = {
      DELIVERY = jsonencode({
        interval = var.interval, app = local.site, group = var.group, files = local.code,
        version  = local.version, subscription = var.subscription, tenant = var.tenant,
        account  = module.archive.account
      })
    }
  }
}
output "url" {
  value = "https://${azurerm_function_app_flex_consumption.cutline.default_hostname}"
}
