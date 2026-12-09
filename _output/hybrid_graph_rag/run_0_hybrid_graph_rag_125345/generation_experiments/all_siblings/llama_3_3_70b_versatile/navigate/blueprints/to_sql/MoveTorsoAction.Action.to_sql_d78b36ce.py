# Node: MoveTorsoAction.to_sql
# ID: MoveTorsoAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self):
            return ORMMoveTorsoAction(self.position)