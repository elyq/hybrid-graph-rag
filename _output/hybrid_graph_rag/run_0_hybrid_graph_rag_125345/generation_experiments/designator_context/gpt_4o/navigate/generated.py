# pylint: skip-file
# type: ignore

# Generated: NavigateAction
# Exemplar: All
# Valid: True

class NavigateAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: LocationDesignatorDescription.Location
        """
        Location designator describing the target location to navigate to
        """
        navigation_mode: str
        """
        The mode of navigation to be used, e.g., 'autonomous', 'manual'
        """
        robot_pose_at_execution: Optional[Pose] = None
        """
        The robot's pose at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the robot's pose changes.
        """
        
        @with_tree
        def perform(self) -> None:
            NavigateMotion(target=self.target_location).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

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

    def __init__(self, target_location: Pose, resolver=None):
        super(NavigateAction, self).__init__(resolver)
        self.target_location: Pose = target_location

    def ground(self) -> Action:
        return self.Action(self.target_location.resolve())