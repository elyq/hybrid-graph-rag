class CuttingAction(ActionDesignatorDescription):
    """Description of the cutting action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_cut: ObjectDesignatorDescription
        cutting_tool: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(target_location=self.object_to_cut.resolve(), tcp_orientation=[0, 0, 0]).resolve().perform()
            GraspMotion(object_designator=self.cutting_tool).resolve().perform()
            MoveTCPMotion(target_location=self.object_to_cut.resolve(), tcp_orientation=[0, 0, 0]).resolve().perform()
            CuttingMotion(object_to_cut=self.object_to_cut.resolve(), cutting_tool=self.cutting_tool.resolve()).resolve().perform()
            ReleaseMotion(object_designator=self.cutting_tool).resolve().perform()

        def to_sql(self) -> ORMcuttingAction:
            return ORMcuttingAction(
                object_to_cut=self.object_to_cut.resolve(),
                cutting_tool=self.cutting_tool.resolve(),
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(ORMcuttingAction(
                object_to_cut=self.object_to_cut.resolve(),
                cutting_tool=self.cutting_tool.resolve(),
            ))


    def __init__(self, object_to_cut: ObjectDesignatorDescription, cutting_tool: ObjectDesignatorDescription, resolver=None):
        super(CuttingAction, self).__init__(resolver)
        self.object_to_cut = object_to_cut
        self.cutting_tool = cutting_tool

    def ground(self) -> Action:
        return self.Action(self.object_to_cut, self.cutting_tool)

    def __iter__(self):
        yield self.object_to_cut
        yield self.cutting_tool