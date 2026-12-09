# Node: MoveTorsoAction.Action.to_sql
# ID: MoveTorsoAction.Action.to_sql_d78b36ce
# Score: 0.8298748533493754
# Source: framework

        def to_sql(self):
            return ORMMoveTorsoAction(self.position)