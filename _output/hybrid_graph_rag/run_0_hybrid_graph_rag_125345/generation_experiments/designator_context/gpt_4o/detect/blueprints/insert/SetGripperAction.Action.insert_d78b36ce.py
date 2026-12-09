# Node: SetGripperAction.Action.insert
# ID: SetGripperAction.Action.insert_d78b36ce
# Score: 0.9003913402557373
# Source: framework

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action