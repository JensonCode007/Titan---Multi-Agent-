import json


def user_approval(name, arguments, input_fn=input):
    print(f"\nApproval required for {name}:")
    print(json.dumps(arguments, indent=2, ensure_ascii=False, default=str))
    return input_fn("Allow this action? Type yes to approve: ").strip().lower() == "yes"
