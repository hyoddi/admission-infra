resource "cloudstack_egress_firewall" "project" {
  network_id = cloudstack_network.project.id

  rule {
    cidr_list = [cloudstack_network.project.cidr]
    protocol  = "tcp"
    ports     = ["53", "80", "443"]
  }

  rule {
    cidr_list = [cloudstack_network.project.cidr]
    protocol  = "udp"
    ports     = ["53", "123"]
  }
}
