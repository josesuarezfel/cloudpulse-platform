.PHONY: serve seed test audit drift docker-up docker-down tf-validate

serve:
	python3 -m cloudpulse serve

seed:
	python3 -m cloudpulse seed

test:
	python3 -m unittest discover -s tests -v

audit:
	python3 -m cloudpulse audit --tenant azure-eu-prod

drift:
	python3 -m cloudpulse drift --tenant azure-eu-prod

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

tf-validate:
	terraform fmt -check -recursive infra/terraform/
