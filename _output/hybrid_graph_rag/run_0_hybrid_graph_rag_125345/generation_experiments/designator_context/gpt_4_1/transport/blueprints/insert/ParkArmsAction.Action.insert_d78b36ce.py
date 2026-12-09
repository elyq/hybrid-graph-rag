# Node: ParkArmsAction.Action.insert
# ID: ParkArmsAction.Action.insert_d78b36ce
# Score: 0.8644042603498376
# Source: framework

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action