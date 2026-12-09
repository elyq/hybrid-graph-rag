class cuttingAction(ActionDesignatorDescription):
    """Description of the action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        object_to_cut: ObjectDesignatorDescription
        cutting_tool: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            GraspActionDescription(self.cutting_tool).resolve().perform()
            CuttingMotion(self.object_to_cut, self.cutting_tool).resolve().perform()
            ReleaseActionDescription(self.cutting_tool).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                object_to_cut=self.object_to_cut,
                cutting_tool=self.cutting_tool,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, object_to_cut: ObjectDesignatorDescription, cutting_tool: ObjectDesignatorDescription, resolver=None):
        super(cuttingAction, self).__init__(resolver)
        self.object_to_cut = object_to_cut
        self.cutting_tool = cutting_tool

    def ground(self) -> Action:
        return self.Action(self.object_to_cut.resolve(), self.cutting_tool.resolve())

    def __iter__(self):
        yield self.object_to_cut
        yield self.cutting_tool