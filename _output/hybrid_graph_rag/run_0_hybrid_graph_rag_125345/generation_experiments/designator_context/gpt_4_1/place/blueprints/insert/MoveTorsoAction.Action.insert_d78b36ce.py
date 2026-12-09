# Node: MoveTorsoAction.Action.insert
# ID: MoveTorsoAction.Action.insert_d78b36ce
# Score: 0.9166960520918872
# Source: framework

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action