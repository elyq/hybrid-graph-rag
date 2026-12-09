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
        Position at which the robot should navigate, given as 6D pose
        """
        goal_pose: Optional[Pose] = None
        """
        Optional goal pose that the robot should navigate to, if different from target
        """
        speed: float = 1.0
        """
        Speed at which the robot should navigate
        """
        arm: str
        """
        Arm that should be used for navigation
        """
        def perform(self) -> None:
            # Retrieve object and robot from designators
            robot = BulletWorld.robot
            target_pose = self.target

            # Perform the motion with the target pose
            MoveTCPMotion(target_pose, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            return ORMNavigateAction(self.target)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target_location: Pose, resolver=None):
        super(NavigateAction, self).__init__(resolver)
        self.target_location: Pose = target_location

    def ground(self) -> Action:
        target_location = self.target_location
        return self.Action(target_location, arm="default_arm")