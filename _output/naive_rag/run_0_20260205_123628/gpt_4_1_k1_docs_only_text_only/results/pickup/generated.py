class pickupAction(ActionDesignatorDescription):
    """ActionDesignator for picking up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object: ObjectDescription

        @with_tree
        def perform(self) -> Any:
            # Move the robot's end effector to the object's grasp pose and close the gripper
            grasp_pose = self.object.get_grasp_pose()
            MoveTCPMotion(grasp_pose).resolve().perform()
            ClosingMotion(self.object).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_id=self.object.id,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object: ObjectDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object = object

    def ground(self) -> Action:
        return self.Action(self.object.resolve())

    def __iter__(self):
        yield self.object