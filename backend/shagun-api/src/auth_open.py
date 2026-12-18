""""No login" authorizer, used while Login=NoLogin.

API Gateway needs one authorizer name for every route. When login is OFF this one is used:
it lets every request through. When Login=CognitoLogin, the Cognito authorizer is used instead
and this function is not called at all.
"""


def handler(event, context=None):
    return {
        "principalId": "anonymous",
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [{"Action": "execute-api:Invoke", "Effect": "Allow",
                           "Resource": event.get("methodArn", "*").split("/")[0] + "/*"}],
        },
    }
