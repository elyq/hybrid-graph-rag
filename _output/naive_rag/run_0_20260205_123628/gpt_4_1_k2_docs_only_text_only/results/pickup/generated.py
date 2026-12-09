class pickupAction(ActionDesignatorDescription):
    """Description of the action to pick up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Move the robot's end effector to the object's grasp pose and close the gripper to pick up
            obj = self.object_designator.resolve()
            MoveTCPMotion(target=obj.grasp_pose).resolve().perform()
            ClosingMotion(gripper=obj.gripper).resolve().perform()
            return True

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_designator=self.object_designator,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_designator: ObjectDesignatorDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_designator = object_designator

    def ground(self) -> Action:
        return self.Action(self.object_designator.resolve())

    def __iter__(self):
        yield self.object_designator