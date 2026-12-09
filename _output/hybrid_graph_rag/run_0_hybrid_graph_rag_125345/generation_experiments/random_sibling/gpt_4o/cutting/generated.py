# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: ParkArmsAction
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        tool: Tools
        """
        Entry from the enum for which arm should be used for cutting
        Entry from the enum for which tool should be used for cutting
        """
        @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add cutting tool configuration for left arm if wanted
            if self.arm in [Arms.LEFT, Arms.BOTH]:
                kwargs["left_arm_tool"] = "cutting"

            # Add cutting tool configuration for right arm if wanted
            if self.arm in [Arms.RIGHT, Arms.BOTH]:
                kwargs["right_arm_tool"] = "cutting"

            CuttingMotion(**kwargs).resolve().perform()

        def to_sql(self) -> ORMActionCutting:
            return ORMActionCutting(self.tool.name)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            cutting_action = super().insert(session)
            session.add(cutting_action)
            session.commit()
            return cutting_action

    def __init__(self, tool: Tools, resolver=None):
        super().__init__(resolver)
        self.tool: Tools = tool

    def ground(self) -> Action:
        return self.Action(self.tool)