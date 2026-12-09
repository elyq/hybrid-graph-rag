# Node: ParkArmsAction.Action.insert
# ID: ParkArmsAction.Action.insert_d78b36ce
# Score: 0.8880864532710098
# Source: framework

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action