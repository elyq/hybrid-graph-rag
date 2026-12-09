class SetGripperActionDesignator(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_position: float

        @with_tree
        def perform(self) -> Any:
            MoveGripperMotion(self.gripper_position).resolve().perform()

        def to_sql(self) -> ORMSetGripperAction:
            return ORMSetGripperAction(
                gripper_position=self.gripper_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, gripper_position: float, resolver=None):
        super(SetGripperActionDesignator, self).__init__(resolver)
        self.gripper_position = gripper_position

    def ground(self) -> Action:
        return self.Action(self.gripper_position)

    def __iter__(self):
        yield self.gripper_position