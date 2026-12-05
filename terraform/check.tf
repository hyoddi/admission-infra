data "cloudstack_zone" "dku" {
  filter {
    name  = "name"
    value = "^DKU$"
  }
}
