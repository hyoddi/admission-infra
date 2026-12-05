resource "cloudstack_instance" "app02" {
  name             = "project-app02-32223745"
  display_name     = "project-app02-32223745"
  service_offering = var.small_offering_id
  template         = var.template_id
  zone             = data.cloudstack_zone.dku.id
  network_id       = cloudstack_network.project.id
  ip_address       = "192.168.50.21"
  root_disk_size   = 20
}
