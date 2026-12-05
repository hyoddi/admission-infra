output "app02_ip" {
  value = cloudstack_instance.app02.ip_address
}

output "zone_id" {
  value = data.cloudstack_zone.dku.id
}

output "lb01_ip" {
  value = cloudstack_instance.lb01.ip_address
}

output "lb02_ip" {
  value = cloudstack_instance.lb02.ip_address
}

output "network_id" {
  value = cloudstack_network.project.id
}

output "app01_ip" {
  value = cloudstack_instance.app01.ip_address
}

output "router_ip" {
  value = var.router_ip
}

output "router_ip_id" {
  value = var.router_ip_id
}

output "data01_ip" {
  value = cloudstack_instance.data01.ip_address
}
