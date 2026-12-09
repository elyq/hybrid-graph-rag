# Node: PlaceAction.to_sql
# ID: PlaceAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(self.arm)