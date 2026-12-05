resource "cloudstack_port_forward" "app01_ssh" {
  ip_address_id = var.router_ip_id

  forward {
    protocol           = "tcp"
    public_port        = 2201
    private_port       = 22
    virtual_machine_id = cloudstack_instance.app01.id
  }

  forward {
    protocol           = "tcp"
    public_port        = 2202
    private_port       = 22
    virtual_machine_id = cloudstack_instance.app02.id
  }

  forward {
    protocol           = "tcp"
    public_port        = 2210
    private_port       = 22
    virtual_machine_id = cloudstack_instance.lb01.id
  }

  forward {
    protocol           = "tcp"
    public_port        = 2211
    private_port       = 22
    virtual_machine_id = cloudstack_instance.lb02.id
  }

  forward {
    protocol           = "tcp"
    public_port        = 2230
    private_port       = 22
    virtual_machine_id = cloudstack_instance.data01.id
  }
}

resource "cloudstack_firewall" "ssh" {
  ip_address_id = var.router_ip_id

  rule {
    cidr_list = ["10.0.0.10/32"]
    protocol  = "tcp"
    ports     = ["2201", "2202", "2210", "2211", "2230"]
  }

  depends_on = [cloudstack_port_forward.app01_ssh]
}
