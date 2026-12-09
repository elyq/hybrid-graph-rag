class DetectFloorItemsAction(ActionDesignatorDescription):
    """ActionDesignatorDescription for detecting items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        robot: Any  # The robot performing the detection

        @with_tree
        def perform(self) -> Any:
            # Assuming there is a DetectObjectsOnFloorMotion in PyCRAM
            # This motion should return a list of detected objects on the floor
            from pycram.motion_designators.detect_motion import DetectObjectsOnFloorMotion
            return DetectObjectsOnFloorMotion(self.robot).resolve().perform()

        def to_sql(self) -> ORMDetectFloorItemsAction:
            return ORMDetectFloorItemsAction(
                robot=self.robot,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, robot_description, resolver=None):
        super(DetectFloorItemsAction, self).__init__(resolver)
        self.robot_description = robot_description

    def ground(self) -> Action:
        return self.Action(self.robot_description.resolve())

    def __iter__(self):
        yield self.robot_description