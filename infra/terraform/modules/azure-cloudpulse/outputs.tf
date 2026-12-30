output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "container_app_fqdn" {
  value = "https://${azurerm_container_app.this.ingress[0].fqdn}"
}

output "key_vault_uri" {
  value = azurerm_key_vault.this.vault_uri
}
