# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        Location in the world at which the robot should look
        """
        frame: str = ""
        """
        The reference frame for the target location
        """

        @with_tree
        def perform(self) -> None:
            LookAtMotion(
                target=self.target_location
            ).resolve().perform()

        def to_sql(self):
            return ORMLookAtAction(self.target_location)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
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

    def __init__(
        self,
        target_locations: List[Pose],
        resolver=None,
    ):
        super(LookAtAction, self).__init__(resolver)
        self.target_locations: List[Pose] = target_locations

    def ground(self) -> Action:
        return self.Action(self.target_locations[0])

    def __iter__(self):
        yield self