CREATE INDEX IF NOT EXISTS idx_items_created_at ON items (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_name_lower ON items (lower(name));
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log (entity, entity_id);
