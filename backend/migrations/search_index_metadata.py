def include_orm_object(obj, name, kind, reflected, compare_to):
    """The PostgreSQL-generated search vector is managed by its SQL migration."""
    if reflected and compare_to is None and getattr(getattr(obj, "table", None), "name", None) == "jobs":
        if (kind, name) in {("column", "search_vector"), ("index", "ix_jobs_search_vector")}:
            return False
    return True
