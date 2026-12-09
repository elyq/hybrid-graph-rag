# Node: SetGripperAction.Action.insert
# ID: SetGripperAction.Action.insert_d78b36ce
# Score: 0.8955163955688477
# Source: framework

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action