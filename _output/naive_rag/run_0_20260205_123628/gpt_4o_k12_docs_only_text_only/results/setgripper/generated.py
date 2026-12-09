class SetGripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        gripper_position: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            ClosingMotion(self.gripper_position).resolve().perform()

        def to_sql(self) -> ORMSetGripperAction:
            # Convert the action to its ORM representation
            return ORMSetGripperAction(
                gripper_position=self.gripper_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper_position: float, resolver=None):
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_position = gripper_position

    def ground(self) -> Action:
        return self.Action(self.gripper_position)

    def __iter__(self):
        yield self.gripper_position