# Node: NavigateAction.Action.insert
# ID: NavigateAction.Action.insert_d78b36ce
# Score: 0.8596881628036499
# Source: framework

        def insert(self, session, *args, **kwargs) -> ORMNavigateAction:
            # initialize position and orientation
            position = Position(*self.target_location.position_as_list())
            orientation = Quaternion(*self.target_location.orientation_as_list())

            # add those to the database and get the primary keys
            session.add(position)
            session.add(orientation)
            session.commit()

            # create the navigate action orm object
            action = super().insert(session)

            # set foreign keys
            action.position = position.id
            action.orientation = orientation.id

            # add it to the db
            session.add(action)
            session.commit()

            return action