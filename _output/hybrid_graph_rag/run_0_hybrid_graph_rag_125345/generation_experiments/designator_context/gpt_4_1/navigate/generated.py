# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: All
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Target pose to which the robot should navigate, given as 6D pose
        """
        robot: str
        """
        Identifier for the robot that should perform the navigation
        """
        @with_tree
        def perform(self) -> None:
            NavigateMotion(
                target=self.target
            ).resolve().perform()
        def to_sql(self):
            return ORMNavigateAction(self.target)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            if self.target:
                position = Position(*self.target.position_as_list())
                orientation = Quaternion(*self.target.orientation_as_list())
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

    def __init__(self, target: Pose, robot: str, resolver=None):
        super().__init__(resolver)
        self.target: Pose = target
        self.robot: str = robot

    def ground(self) -> Action:
        return self.Action(self.target, self.robot)