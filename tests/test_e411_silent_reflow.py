import pytest
from PIL import Image
from scripts.e411_silent_reflow import stage,classify,quality

def test_landscape_full_width_center():
    assert stage([1920,1080],False)==[0,656.25,1080,1263.75]

def test_square_full_source():
    assert stage([1080,1080],False)==[0,400,1080,1480]
    assert stage([1080,1080],True)==[25,450,1055,1480]

def test_no_portrait_crop():
    with pytest.raises(ValueError):stage([1080,1920],False)

def test_photo_never_counts_as_filmed_action():
    i=Image.new("RGB",(20,20),"red")
    assert classify({"type":"photo"},[i],[i,i],{"evidencia_visual":"movimento"})[0]=="FILMED_ACTION_REQUIRED"
    assert classify({"type":"video"},[i,i],[i,i],{})[0]=="SOURCE_LOW_MOTION_CHECK_ACTION"
    assert classify({"type":"video"},[],[i,i],{})[0]=="REVIEW_BLOCKED"

def test_render_change_distinct_from_source_change():
    a=Image.new("RGB",(20,20),"red");b=Image.new("RGB",(20,20),"blue")
    assert classify({"type":"video"},[a,b],[a,a],{})[0]=="CHECK_RENDER_OR_WINDOW"
    assert classify({"type":"video"},[a,b],[a,b],{})[0]=="OBSERVED_PIXEL_CHANGE_NOT_SEMANTIC_APPROVAL"

def test_similarity():
    im=Image.new("RGB",(270,480),"red")
    assert quality(im,Image.new("RGB",(200,100),"red"),[0,0,1080,1920])["mae"]==0
