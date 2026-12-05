variable "api_url" {
  description = "Solid Cloud API 주소"
  type        = string
}

variable "api_key" {
  description = "Solid Cloud API Key"
  type        = string
  sensitive   = true
}

variable "secret_key" {
  description = "Solid Cloud Secret Key"
  type        = string
  sensitive   = true
}

variable "small_offering_id" {
  type = string
}

variable "template_id" {
  type = string
}

variable "network_offering_id" {
  type = string
}

variable "router_ip" {
  type = string
}

variable "router_ip_id" {
  type = string
}

variable "medium_offering_id" {
  type = string
}
