class detectItemsOnFloorAction(ActionDesignatorDescription):
    """
    ActionDesignatorDescription for detecting items on the floor.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        robot: Any  # The robot performing the detection

        @with_tree
        def perform(self) -> Any:
            # This is a placeholder for the actual perception pipeline.
            # In a real implementation, this would trigger the robot's perception system
            # to detect objects on the floor and return a list of detected items.
            # For example:
            # detected_items = DetectItemsOnFloorMotion(self.robot).resolve().perform()
            # return detected_items
            pass

        def to_sql(self) -> ORMdetectItemsOnFloorAction:
            return ORMdetectItemsOnFloorAction(
                robot=self.robot,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, robot_description, resolver=None):
        super(detectItemsOnFloorAction, self).__init__(resolver)
        self.robot_description = robot_description

    def ground(self) -> Action:
        return self.Action(self.robot_description.resolve())

    def __iter__(self):
        yield self.robot_description