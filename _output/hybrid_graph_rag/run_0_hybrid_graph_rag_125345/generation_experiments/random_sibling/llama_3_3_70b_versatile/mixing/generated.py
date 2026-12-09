# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: NavigateAction
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target_location: Pose
        """
        
        Location to which the robot should be navigated
        
        """
        mixing_location: Pose
        """
        Location where the mixing action should be performed
        """
        mixing_tool: Tool
        """
        Tool used for mixing
        """
        mixing_speed: float
        """
        Speed at which the mixing action should be performed
        """
        mixing_duration: float
        """
        Duration for which the mixing action should be performed
        """
        @with_tree
        def perform(self) -> None:
            MixingMotion(self.target_location).resolve().perform()
        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction()
        def insert(self, session, *args, **kwargs) -> ORMMixingAction:
            # initialize mixing parameters
            mixing_parameters = MixingParameters(*self.mixing_parameters_as_list())

            # add those to the database and get the primary key
            session.add(mixing_parameters)
            session.commit()

            # create the mixing action orm object
            action = super().insert(session)

            # set foreign key
            action.mixing_parameters = mixing_parameters.id

            # add it to the db
            session.add(action)
            session.commit()

            return action

    def __init__(self, mixing_containers: List[Container], resolver=None):
        super(MixingAction, self).__init__(resolver)
        self.mixing_containers: List[Container] = mixing_containers

    def ground(self) -> Action:
        return self.MixingAction.Action(target_location=Pose(), mixing_location=Pose(), mixing_tool=Tool(), mixing_speed=0.0, mixing_duration=0.0)