output "vpc_id" {
  value = aws_vpc.main.id
}
output "postgres_endpoint" {
  value = aws_db_instance.postgres.endpoint
}
output "redis_endpoint" {
  value = aws_elasticache_cluster.redis.cache_nodes[0].address
}
