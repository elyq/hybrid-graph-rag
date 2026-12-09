# Node: MoveTorsoAction.Action.to_sql
# ID: MoveTorsoAction.Action.to_sql_d78b36ce
# Score: 0.826473693109202
# Source: framework

        def to_sql(self):
            return ORMMoveTorsoAction(self.position)