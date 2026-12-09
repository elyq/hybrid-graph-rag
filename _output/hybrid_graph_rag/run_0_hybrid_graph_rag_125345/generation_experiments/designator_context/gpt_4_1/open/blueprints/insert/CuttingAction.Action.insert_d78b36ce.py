# Node: CuttingAction.Action.insert
# ID: CuttingAction.Action.insert_d78b36ce
# Score: 0.8091635386059151
# Source: framework

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting cutting action data goes here
            session.add(action)
            session.commit()

            return action