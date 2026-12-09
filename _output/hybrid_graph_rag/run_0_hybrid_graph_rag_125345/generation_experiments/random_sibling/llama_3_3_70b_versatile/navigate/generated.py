# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: PlaceAction
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        destination_location: Pose
        """
        Pose in the world at which the robot should navigate to
        """
        target_object: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that the robot should navigate to
        """
        robot_id: str
        """
        ID of the robot that should perform the navigation action
        """
        speed: float
        """
        Speed at which the robot should navigate
        """
        @with_tree
        def perform(self) -> None:
            NavigateMotion(
                target=self.destination_location,
            ).resolve().perform()
        def to_sql(self) -> ORMNavigateAction:
            return ORMNavigateAction(self.target_object)
        def insert(self, session, *args, **kwargs) -> ORMNavigateAction:
            action = super().insert(session)

            if self.destination_location:
                position = Position(*self.destination_location.position_as_list())
                orientation = Quaternion(*self.destination_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.target_position = position.id
                action.target_orientation = orientation.id
            else:
                action.target_position = None
                action.target_orientation = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        target_location: Pose,
        speed: float,
        resolver=None,
    ):
        super(NavigateAction, self).__init__(resolver)
        self.target_location: Pose = target_location
        self.speed: float = speed

    def ground(self) -> Action:
        location_desig = (
            self.location_designator_description
            if isinstance(
                self.location_designator_description, ObjectDesignatorDescription.Location
            )
            else self.location_designator_description.resolve()
        )

        return self.Action(location_desig, None, None, self.speed)