# pylint: skip-file
# type: ignore

# Generated: SetGripperAction
# Exemplar: CuttingAction
# Valid: True

class SetGripperAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The name of the gripper to be set.
        """
        state: str
        """
        The desired state of the gripper, e.g., 'open' or 'closed'.
        """
        force: float
        """
        The force to be applied by the gripper.
        """
        arm: str
        """
        The arm associated with the gripper.
        """
        object_designator: Optional[ObjectDesignatorDescription.Object] = None
        """
        Optional object designator for the object being grasped or released.
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, repr=False, default=None)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the gripper state at execution
            self.object_at_execution = self.object_designator

            # Retrieve the robot and gripper from designators
            # (Assume gripper and arm are string names, robot is resolved elsewhere)
            # The following is a placeholder for actual robot/gripper resolution logic
            # robot = resolve_robot(self.arm)
            # gripper = resolve_gripper(self.gripper)

            # Determine the target gripper state (open/close/position)
            target_state = self.state

            # Optionally visualize or log the intended gripper action
            # BulletWorld.current_bullet_world.add_vis_axis(gripper.get_pose())

            # Perform the gripper action
            # The following is a placeholder for actual robot API calls
            if target_state == "open":
                pass  # robot.open_gripper(gripper)
            elif target_state == "close":
                pass  # robot.close_gripper(gripper)
            else:
                pass  # robot.set_gripper_position(gripper, target_state)

        def to_sql(self) -> ORMSetGripperAction:
            return ORMSetGripperAction(self.arm, self.state)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # Additional logic for inserting set gripper action data goes here
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        gripper_designator_description: ObjectDesignatorDescription,
        gripper_states: List[str],
        resolver=None,
    ):
        super(SetGripperAction, self).__init__(resolver)
        self.gripper_designator_description: ObjectDesignatorDescription = gripper_designator_description
        self.gripper_states: List[str] = gripper_states

    def ground(self) -> Action:
        return next(iter(self))

    def __iter__(self):
        # This is a placeholder for the actual iterator logic
        for gripper_state in self.gripper_states:
            yield SetGripperAction.Action(
                gripper="gripper",  # Placeholder, should resolve from designator
                state=gripper_state,
                force=1.0,  # Placeholder value
                arm="arm",  # Placeholder, should resolve from designator
                object_designator=None
            )