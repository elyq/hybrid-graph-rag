# Node: PickUpAction.insert
# ID: PickUpAction.Action.insert_d78b36ce
# Score: 1.0
# Source: sibling

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action