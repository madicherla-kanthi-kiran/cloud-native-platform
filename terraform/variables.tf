variable "project" {
  type    = string
  default = "cloud-native-platform"
}
variable "aws_region" {
  type    = string
  default = "ap-south-1"
}
variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}
variable "availability_zones" {
  type    = list(string)
  default = ["ap-south-1a", "ap-south-1b"]
}
variable "db_instance_class" {
  type    = string
  default = "db.t3.micro"
}
variable "cache_node_type" {
  type    = string
  default = "cache.t3.micro"
}
variable "db_password" {
  type      = string
  sensitive = true
}
variable "tags" {
  type = map(string)
  default = {
    Project   = "cloud-native-platform"
    ManagedBy = "terraform"
  }
}
