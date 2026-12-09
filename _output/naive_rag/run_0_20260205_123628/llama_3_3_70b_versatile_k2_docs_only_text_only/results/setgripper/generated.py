class setgripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_position: float

        @with_tree
        def perform(self) -> Any:
            ClosingMotion(gripper_position=self.gripper_position).resolve().perform()

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper_position=self.gripper_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())


    def __init__(self, gripper_position: float, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_position = gripper_position

    def ground(self) -> Action:
        return self.Action(self.gripper_position)

    def __iter__(self):
        yield self.gripper_position