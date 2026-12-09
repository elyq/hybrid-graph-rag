class transportAction(ActionDesignatorDescription):
    """ActionDesignator for transporting a box from one location to another."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        box: ObjectDesignatorDescription
        from_location: ObjectDesignatorDescription
        to_location: ObjectDesignatorDescription
        robot: ObjectDesignatorDescription
        arm: Arms = Arms.RIGHT

        @with_tree
        def perform(self) -> Any:
            # Park arms before starting
            ParkArmsActionDescription([self.arm]).resolve().perform()

            # Move torso up for better reach
            MoveTorsoActionDescription([TorsoState.HIGH]).resolve().perform()

            # Navigate to the box location
            pickup_pose = CostmapLocation(
                target=self.box,
                reachable_for=self.robot,
                reachable_arm=self.arm
            )
            NavigateActionDescription(target_location=pickup_pose).resolve().perform()

            # Grasp the box
            grasp_description = GraspDescription(
                ApproachDirection.FRONT,
                VerticalAlignment.NoAlignment,
                False
            )
            PickUpActionDescription(
                object_designator=self.box,
                arm=[self.arm],
                grasp_description=grasp_description
            ).resolve().perform()

            # Park arms after pick up
            ParkArmsActionDescription([self.arm]).resolve().perform()

            # Navigate to the destination location
            place_pose = SemanticCostmapLocation(
                "target_surface",
                self.to_location.resolve(),
                self.box.resolve()
            )
            place_stand = CostmapLocation(
                place_pose,
                reachable_for=self.robot,
                reachable_arm=[self.arm],
                object_in_hand=self.box.resolve()
            )
            NavigateActionDescription(target_location=place_stand).resolve().perform()

            # Place the box
            PlaceActionDescription(
                self.box,
                target_location=place_pose,
                arm=[self.arm]
            ).resolve().perform()

            # Park arms after placing
            ParkArmsActionDescription([self.arm]).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            return ORMtransportAction(
                box=self.box,
                from_location=self.from_location,
                to_location=self.to_location,
                robot=self.robot,
                arm=self.arm
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, box: ObjectDesignatorDescription, from_location: ObjectDesignatorDescription,
                 to_location: ObjectDesignatorDescription, robot: ObjectDesignatorDescription, arm: Arms = Arms.RIGHT, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box = box
        self.from_location = from_location
        self.to_location = to_location
        self.robot = robot
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.box.resolve(),
            self.from_location.resolve(),
            self.to_location.resolve(),
            self.robot.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.box
        yield self.from_location
        yield self.to_location
        yield self.robot
        yield self.arm