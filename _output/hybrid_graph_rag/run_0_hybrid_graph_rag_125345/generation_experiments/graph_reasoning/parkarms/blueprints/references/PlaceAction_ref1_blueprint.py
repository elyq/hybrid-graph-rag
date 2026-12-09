# Node: PlaceAction
# ID: PlaceAction_d78b36ce
# Complexity Score: 47
# Reference Index: 1
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be place
        """
        arm: str
        """
        Arm that is currently holding the object
        """
        target_location: Pose
        """
        Pose in the world at which the object should be placed
        """

            @with_tree
        def perform(self) -> None:
            PlaceMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()

            def to_sql(self) -> ORMPlaceAction:
            return ORMPlaceAction(self.arm)

            def insert(self, session, *args, **kwargs) -> ORMPlaceAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            session.add(action)
            session.commit()
            return action