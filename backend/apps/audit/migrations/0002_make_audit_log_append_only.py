from django.db import migrations


CREATE_APPEND_ONLY_TRIGGER = """
CREATE FUNCTION royalmarket_prevent_audit_log_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Audit log entries are append-only and cannot be changed';
END;
$$;

CREATE TRIGGER audit_log_append_only
BEFORE UPDATE OR DELETE ON audit_auditlog
FOR EACH ROW
EXECUTE FUNCTION royalmarket_prevent_audit_log_mutation();
"""

DROP_APPEND_ONLY_TRIGGER = """
DROP TRIGGER IF EXISTS audit_log_append_only ON audit_auditlog;
DROP FUNCTION IF EXISTS royalmarket_prevent_audit_log_mutation();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=CREATE_APPEND_ONLY_TRIGGER,
            reverse_sql=DROP_APPEND_ONLY_TRIGGER,
        )
    ]
