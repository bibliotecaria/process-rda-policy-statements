"""
Program to process preprocessed csv file of updates to DITA files.
Input csv columns: New (T/F), Revised policy for update (plain English), Revised markup, Paragraph (number), filename (subdirectories and filename), xrefID, divID
Output: updated DITA files into new, replicated subdirectory structure, log file
Log file format: csv: Message, all Input columns
"""

import csv
import os.path
import os
import re
import argparse
import sys
import datetime
import xml.etree.ElementTree as ET

logs = []
update_list = {}

def print_logline(line):
    return(f"{line["time"]}\t{line["status"]}\t{line["statement"]}\t{line["filename"]}\t{line["divID"]}\t{line["error"]}")

def write_log(log):
    try:
        with open(log, "w", newline='', encoding='utf-8') as myfile:
            for line in logs:
                myfile.write(print_logline(line))
    except Exception as e:
        sys.exit((f"Problem found in writing to {myfile}: {e.__class__.__doc__} [{e.__class__.__name__}]"))

def logline(status, statement, filename = "", divID = "", error = ""):
    t = datetime.datetime.now()
    tstring = t.strftime("%Y-%m-%d %H:%M:%S")
    line = {
        "time" : tstring,
        "status" : status,
        "statement" : statement,
        "filename" : filename,
        "divID" : divID,
        "error" : error
        }
    logs.append(line)
    return(line)


def get_update_list(input_filename):
    with open(input_filename, newline='', encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        counter = 0
        for row in reader:
            counter += 1
            if row["filename"] in update_list:
                update_list[row["filename"]].append(row)
            else:
                update_list[row["filename"]] = [row]

def check_markup(rev_markup):
    markup = rev_markup.strip()
    if not markup.startswith("<p") or not markup.endswith("</p>"): # this is wrong, we have to fix it
        markup = "<p>" + markup + "</p>"
    return(markup)

# returns None for successful update, otherwise error message
def add_para(rev_markup, parano, div):
    # add paragraph mark up check for rev_markup text 2026-12-31
    try:
        markup_element = ET.Element("p")
        markup_element.text = rev_markup
        div.insert(parano, markup_element)
    except Exception as e:
        return(f"{e.message} Unable to add paragraph {parano+1} [{rev_markup}]")
    return(None)

# returns None for successful update, otherwise error message
def replace_para(div, rev_markup, parano, plist):
    pass

# returns None for successful update, otherwise error message
def delete_para(div, parano, plist):
    p = plist[parano]
    # error check to remove paragraph inside div
    try:
        div.remove(p)
    except Exception as e:
        return(f"{e.message} Unable to remove paragraph {parano+1} [{p}]")
    return(None)

# returns True for successful update, otherwise False and print log
def execute_update(div, update_row):
    # get paragraph number from update row in XXupdate.csv
    parano = update_row["Paragraph"]
    parano = int(parano) - 1
    isnew = (update_row["New"] == "TRUE")
    print(update_row)
    # get paragraph list of div in DITA file
    plist = div.findall("p")
    ismismatch = False
    if len(plist) < parano:
        if isnew:
            if (len(plist)+1) > parano:
                ismismatch = False
            else:
                ismismatch = True
        else:
            ismismatch = True
    if ismismatch:
        print_logline(logline("Warning", "Paragraph number mismatch", f"{update_row["filename"]}, {update_row["divID"]}"))
        return(False)
    para = check_markup(update_row["Revised markup"])
    if update_row["Revised policy for update"] == "DELETE":
        retval = delete_para(div, parano, plist)
        if retval is not None:
            print_logline(logline("Warning", retval, f"{update_row["filename"]}, {update_row["divID"]}"))
    elif isnew:
        retval = add_para(para, parano, div)
        if retval is not None:
            print_logline(logline("Warning", retval, f"{update_row["filename"]}, {update_row["divID"]}"))
    else:
        print("modify")

def process_update_list(directory, output_directory):
    for filename in update_list:
        filepath = directory + "/" + filename
        output_filepath = output_directory + "/" + filename
        # split output_filepath at forward slashes in order to create all subdirectories and then put back together with filename
        slist = output_filepath.split("/")
        slist = slist[:-1]
        subdirs = "/".join(slist)
        try:
            os.makedirs(subdirs, exist_ok=True)
        except Exception as e:
            print(print_logline(logline("Warning", "New DITA subdirectory not created", subdirs, f"{e.__class__.__doc__} [{e.__class__.__name__}]")))
            continue
            # we can't process a file if we cannot write it out
        try:
            tree = ET.parse(filepath)
            topic = tree.getroot()
            #topic is root of DITA file
            for update_row in update_list[filename]:
                path = './/*[@id="'+ update_row["divID"] +'"]'
                div = topic.find(path)
                if div is not None:
                    #decide on what to do with div here: add, replace, or delete
                    execute_update(div, update_row)
                else:
                    print(print_logline(logline("Warning", "Div not found", filepath, f"Element with specified ID [{path}] not found.")))
            # write out new file to output_filepath
            try:
                f = open(output_filepath, 'w')
                tree.write(f, encoding='unicode', method='xml')
                print(print_logline(logline("Success", "File written ", output_filepath))) 
            except (IOError, PermissionError) as e:
                print(print_logline(logline("Failure", "Wrote new DITA file", output_filepath, f"{e.__class__.__doc__} [{e.__class__.__name__}]")))
        except FileNotFoundError:
            print(print_logline(logline("Failure", "Opened DITA file", filepath, "File not found.")))        
        except ET.ParseError:
            print(print_logline(logline("Failure", "Parsed DITA file", filepath, f"{e.__class__.__doc__} [{e.__class__.__name__}]")))
        except Exception as e:
            err = f"{e.__class__.__doc__} [{e.__class__.__name__}]"
            print(err)


if __name__ == "__main__":
    print(print_logline(logline("Success", "Start process")))
    parser = argparse.ArgumentParser(description='Get options.')
    parser.add_argument("-old", help="Path to old subdirectory required.")
    parser.add_argument("-new", help="Path to new subdirectory required.")
    parser.add_argument("-update", help="Path to preprocessed updates csv file required.")
    parser.add_argument("-log", help="Path to log csv file required.")
    args = parser.parse_args()
    input_filename = args.update
    output_directory = args.new
    input_directory = args.old
    log_file = args.log
    err = ""
    if not os.path.exists(input_filename):
        err = "Can't find filename " + input_filename + "; "
    if not os.path.exists(input_directory):
        err += "Can't find input directory " + input_directory + "; "
    try:
        os.makedirs(output_directory, exist_ok=True)
        print(print_logline(logline("Success", "Created output directory", output_directory)))
    except Exception as e:
        err += "Error creating directory " + output_directory + " [" + e + "] "
    if err != "":
        print_logline(logline("Abort", err))
        write_log(log_file)
        sys.exit(f"Aborted for error(s); see log file {log_file}")
    # now we're good!
    get_update_list(input_filename)
    process_update_list(input_directory, output_directory)
    print("done")

