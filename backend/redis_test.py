import redis
import time

#Establish connection with redis

r=redis.Redis(
    host="localhost",
    port =6379,
    decode_responses=True
)

#Test connection
print("Redis connected", r.ping())

#Store a value
r.set("product:1:name","Wiresless Mouse")
r.set("product:2:name","Gaming Pad",ex=10)

#Retrive the value
product_name=r.get("product:2:name")
product_ttl=r.ttl("product:2:name")

print("Product",product_name,product_ttl)

time.sleep(12)

print("After expiration:", r.get("product:2:name"))
