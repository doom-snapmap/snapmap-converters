def md6def_tail(props: str = "", kits: str = "") -> str:
    """Close the model definition with the required prop, eye and weight sections in parser order."""
    return ("\tprops {\n" + props + "\t}\n"
            "\teyeInfoCollection 0 {\n\t}\n"
            + kits +
            "\tuserChannelWeightGroupOverride {\n\t\t\"MD6_WEIGHTGROUP_ALL\"\n\t}\n")
