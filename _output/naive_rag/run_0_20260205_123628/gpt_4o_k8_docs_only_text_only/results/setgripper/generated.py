class setgripperAction(ActionDesignatorDescription):
    """Description of the action to set the gripper."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper_position: float

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes
            SetGripperMotion(self.gripper_position).resolve().perform()

        def to_sql(self) -> ORMsetgripperAction:
            return ORMsetgripperAction(
                gripper_position=self.gripper_position,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, gripper_position_description: float, resolver=None):
        super(setgripperAction, self).__init__(resolver)
        self.gripper_position_description = gripper_position_description

    def ground(self) -> Action:
        return self.Action(self.gripper_position_description.resolve())

    def __iter__(self):
        yield self.gripper_position_description