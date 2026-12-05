resource "cloudstack_network" "project" {
  name             = "project-net-32223745"
  display_text     = "Infrastructure project network"
  cidr             = "192.168.50.0/24"
  network_offering = var.network_offering_id
  zone             = data.cloudstack_zone.dku.id
}

resource "cloudstack_instance" "app01" {
  name             = "project-app01-32223745"
  display_name     = "project-app01-32223745"
  service_offering = var.small_offering_id
  template         = var.template_id
  zone             = data.cloudstack_zone.dku.id

  network_id     = cloudstack_network.project.id
  ip_address     = "192.168.50.20"
  root_disk_size = 20
}

resource "cloudstack_instance" "data01" {
  name             = "project-data01-32223745"
  display_name     = "project-data01-32223745"
  service_offering = var.medium_offering_id
  template         = var.template_id
  zone             = data.cloudstack_zone.dku.id

  network_id     = cloudstack_network.project.id
  ip_address     = "192.168.50.30"
  root_disk_size = 20
}
