# Node: BelieveObject.Object.to_sql
# ID: BelieveObject.Object.to_sql_549f550c
# Score: 0.8206769911689071
# Source: framework

        def to_sql(self) -> ORMBelieveObject:
            return ORMBelieveObject(self.type, self.name)