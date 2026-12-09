# Node: ObjectPart.Object.to_sql
# ID: ObjectPart.Object.to_sql_549f550c
# Score: 0.7717015434412526
# Source: framework

        def to_sql(self) -> ORMObjectPart:
            return ORMObjectPart(self.type, self.name)